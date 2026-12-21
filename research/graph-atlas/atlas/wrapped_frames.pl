use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use WrappedFrames qw(body framed repaired);
use ApacheFields qw(digest);
use AtlasTables qw(rows index_by);
use JSON::PP;
use Time::HiRes qw(sleep);
use Digest::SHA qw(sha256_hex);
use Encode qw(encode_utf8);

my ($root,@waves) = @ARGV;
die "expected root and waves" unless @waves;
my $projection;
if (defined $ENV{STACK_PROJECTIONS}) {
    open $projection, '>:encoding(UTF-8)', $ENV{STACK_PROJECTIONS} or die $!;
    print $projection "issue\tstem\tmethod\tline\n";
}
my %counts = (original=>271, ninth=>215, tenth=>180, eleventh=>313, twelfth=>178, thirteenth=>91, fourteenth=>466,
    fifteenth=>91, sixteenth=>27, seventeenth=>81);

sub measure {
    my ($positions,$edits) = @_;
    my (%stems,%methods,%lines);
    for my $p (@$positions) {
        my ($stem,$name,$line) = @$p;
        for my $e (@$edits) {
            next unless $e =~ m{(?:^|/)([^/]+)\.java:(\d+)-(\d+) (.+)$};
            next unless $stem eq $1;
            $stems{$e}=1;
            next unless $name eq $4;
            $methods{$e}=1;
            $lines{$e}=1 if $2<=$line && $line<=$3;
        }
    }
    return (scalar keys %stems, scalar keys %methods, scalar keys %lines);
}

print join(',',qw(wave issue primary outside gold desc_sha256 original_frames stem method line joins wrap80
                 fixed_frames fixed_stem fixed_method fixed_line named_summary)),"\n";
for my $wave (@waves) {
    die $wave unless $counts{$wave};
    my $base="whole/results/$wave";
    my $original = $wave eq 'original';
    my $pairs=index_by("results/$wave-pairs.csv",'issue');
    my $cases=$original ? $pairs : index_by("$base/eligibility.csv",'issue');
    die "$wave intake" unless keys(%$pairs)==$counts{$wave} && keys(%$cases)==$counts{$wave};
    my (%gold,%wanted,%ledger,%positions);
    for my $file ($original ? ("$base/flink-targets.csv","$base/zookeeper-targets.csv") : "$base/targets.tsv.gz") {
        for my $r (rows($file)) {
            die "unexpected target" unless $cases->{$r->{issue}};
            push @{$gold{$r->{issue}}}, $r->{method};
        }
    }
    for my $q (keys %$cases) {
        my ($prefix) = split /-/, $q;
        $wanted{$original ? '.' : $prefix}{$q}=1;
        $gold{$q} //= [];
        die "missing label $q" unless @{$gold{$q}} == $cases->{$q}{gold};
    }
    for my $prefix (sort keys %wanted) {
        my @pages = $original ? glob("$root/jira-all-*.json") : glob("$root/$wave/jira/$prefix/*.json");
        for my $page (@pages) {
            open my $in, '-|', 'jq','-c','--argjson','ids',encode_json($wanted{$prefix}),
                '.issues[] | select($ids[.key]) | [.key,.fields]', $page or die $!;
            while (<$in>) {
                my ($q,$fields)=@{decode_json($_)};
                die "$q digest" if !$original && digest($fields) ne $pairs->{$q}{fields_sha256};
                my $text=$fields->{description} // '';
                my $raw=body($text);
                my ($fixed,$steps)=repaired($raw);
                my @before=framed($raw);
                my @after=framed($fixed);
                for my $p (@before,@after) {
                    next unless length($p->[0]) && length($p->[1]) && $p->[2] < 2**31;
                    $positions{$q}{join("\t", $p->[0],$p->[1],int($p->[2]))}=1;
                }
                my @m=measure(\@before,$gold{$q});
                my @n=measure(\@after,$gold{$q});
                my $ref=$cases->{$q};
                if (!$original) {
                    die "$q frame $m[1]" unless ($m[1]>0?1:0) == $ref->{frame_gold};
                    die "$q outside $m[0]" unless ($m[0]>0?0:1) == $ref->{outside};
                }
                my %named;
                for my $s (@{$gold{$q}}) {
                    my ($file,$name)=$s=~m{(?:^|/)([^/]+)\.java:\d+-\d+ (.+)$} or die $s;
                    $named{$s}=1 if ($fields->{summary}//'') =~ /(?<![\w\$])\Q$file.$name\E(?![\w\$])/u;
                }
                die "duplicate $q" if $ledger{$q};
                $ledger{$q}=join(',', $wave,$q,$original?$ref->{strict}:$ref->{primary},
                    $ref->{outside}//'', $ref->{gold},sha256_hex(encode_utf8($text)),scalar @before,@m,
                    scalar @$steps,scalar(grep {$_->[2]==80} @$steps), scalar @after,@n,scalar keys %named);
            }
            close $in or die $page;
            sleep 0.1;
        }
    }
    die "$wave coverage" unless keys(%ledger)==$counts{$wave};
    if ($projection) {
        for my $q (sort keys %positions) {
            print $projection "$q\t$_\n" for sort keys %{$positions{$q}};
        }
    }
    print $ledger{$_},"\n" for sort keys %ledger;
}
close $projection or die $! if $projection;
