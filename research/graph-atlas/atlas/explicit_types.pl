use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ReportChannels qw(observations);
use FormatBinding qw(format_types);
use ApacheFields qw(digest);
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);
use JSON::PP;
use Time::HiRes qw(sleep);

my $root=shift or die 'expected intake root';
my %want;
my %wrapped;
my $distance=index_by('results/remote-distance-cases.csv','issue');
for my $file ('wrapped',map {"wrapped-$_"} qw(thirteenth fourteenth fifteenth sixteenth)) {
    for my $r (rows("results/$file.csv")) {
        my ($w,$q)=@$r{qw(wave issue)};
        next unless $r->{primary} || $w eq 'original';
        my ($prefix) = split /-/,$q;
        $want{$w}{$w eq 'original' ? '.' : $prefix}{$q}=1;
        die $q if $wrapped{$q};
        $wrapped{$q}=$r;
    }
}
my %result;
for my $w (sort keys %want) {
    my $old=$w eq 'original';
    my $dir="whole/results/$w";
    my $pairs=index_by("results/$w-pairs.csv",'issue');
    my $ranks=$old ? $distance : index_by("$dir/all-audit.csv",'issue');
    my %gold;
    for my $r (rows($old ? 'whole/results/full-roots/targets.csv' : "$dir/targets.tsv.gz")) {
        push @{$gold{$r->{issue}}},$r->{method};
    }
    for my $prefix (sort keys %{$want{$w}}) {
        my @pages=$old ? glob("$root/jira-all-*.json") : glob("$root/$w/jira/$prefix/*.json");
        die $prefix unless @pages;
        open my $h,'-|','jq','-c','--argjson','ids',encode_json($want{$w}{$prefix}),
            '.issues[] | select($ids[.key]) | [.key,.fields]',@pages or die $!;
        while (<$h>) {
            my ($q,$fields)=@{decode_json($_)};
            my $r=$wrapped{$q};
            my $a=$ranks->{$q};
            my $text=$fields->{description}//'';
            die "$q digest" if (!$old && digest($fields) ne $pairs->{$q}{fields_sha256})
                || sha256_hex(encode_utf8($text)) ne $r->{desc_sha256} || $result{$q};
            my ($logs,$headers)=observations($text);
            my @headers=grep {!/^\s*Suppressed:/} @$headers;
            my @obs=(@$logs,@headers);
            my %named=map {$_=>1} format_types(@obs);
            my %hit;
            die "$q gold" unless @{$gold{$q}}==$r->{gold};
            for my $key (@{$gold{$q}}) {
                my ($stem,$name)=$key=~m{(?:^|/)([^/]+)\.java:\d+-\d+ (.+)$} or die $q;
                for my $k (qw(log header)) {
                    my $channel=$k eq 'log' ? $logs : \@headers;
                    $hit{$k}=1 if grep { /(?<!\w)\Q$stem\E(?!\w)/u } @$channel;
                }
                $hit{format}=1 if $named{$stem};
                $hit{constructor}=1 if $named{$stem} && $name eq $stem;
            }
            my $prior=$old ? $a->{prior} : ($a->{initialized}>0 && $a->{initialized}<=10);
            my $deep=$old ? $a->{deep_receiver} : $a->{deep_receiver_targets}>0;
            my $file=$r->{stem} || $r->{fixed_stem};
            my $visible=$file || $hit{log} || $hit{header};
            $result{$q}=join(',',$w,$q,$pairs->{$q}{repo},$r->{primary},$old ? $a->{distant} : '',
                $r->{gold},scalar(@$logs),scalar(@headers),0+!!$file,$hit{log}//0,$hit{header}//0,
                0+!$visible,scalar(keys %named),$hit{format}//0,$hit{constructor}//0,0+$prior,0+$deep);
        }
        close $h or die $prefix;
        sleep 0.1;
    }
}
die 'incomplete sample' unless keys(%result)==keys(%wrapped) && keys(%result)==514;
print "wave,issue,repo,primary,distant,gold,logs,headers,frame_stem,log_stem,header_stem,unmentioned,named_types,named_edit,named_constructor,prior,deep\n";
print "$result{$_}\n" for sort keys %result;
