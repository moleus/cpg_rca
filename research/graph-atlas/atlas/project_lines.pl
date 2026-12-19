use strict;
use warnings;
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest);
use JSON::PP;
use Time::HiRes qw(sleep);
use Encode qw(encode_utf8);
my ($root,$lines) = @ARGV;
die "expected cache and line output\n" unless defined $lines;
my (%inputs,%hash,%wave,%groups,%count,%read,%matches,@order);
open my $list, '<', 'results/project-census.csv' or die $!;
<$list>;
while (<$list>) {
    my ($key,$repo,$dataset) = split /,/;
    die $key if $wave{$key};
    $wave{$key} = $dataset;
    my ($prefix) = split /-/,$key;
    $groups{"$dataset/jira/$prefix"}{$key} = 1;
    push @order,$key;
}
for my $file (glob('results/*-pairs.csv')) {
    open my $h,'<',$file or die $!;
    while (<$h>) {
        my ($key,undef,$sha) = split /,/;
        next unless exists $wave{$key} && $file eq "results/$wave{$key}-pairs.csv";
        die $key unless $sha =~ /^[a-f0-9]{64}$/ && !$hash{$key};
        $hash{$key}=$sha;
    }
}
open my $seeds,'-|','gzip','-dc','results/project-roots.tsv.gz' or die $!;
<$seeds>;
while (<$seeds>) {
    chomp;
    my ($key,$kind,$rank,$method) = split /\t/;
    next unless $kind eq 'frame';
    die $method unless $method =~ m{(?:^|/)([^/]+)\.java:(\d+)-(\d+) (.+)$};
    my ($stem,$lo,$hi,$name)=($1,$2,$3,$4);
    push @{$inputs{$key}},[$rank,$method,$stem,$name,$lo,$hi];
}
close $seeds or die $!;
for my $dir (sort keys %groups) {
    my $wanted = encode_json($groups{$dir});
    for my $p (sort glob("$root/$dir/*.json")) {
        open my $f,'-|','jq','-c','--argjson','ids',$wanted,
            '.issues[] | select($ids[.key]) | [.key,.fields]', $p or die $!;
        while (<$f>) {
            my ($key,$fields)=@{decode_json($_)};
            die "source $key" unless !$read{$key}++ && $hash{$key} && digest($fields) eq $hash{$key};
            my $body = $fields->{description} // '';
            my ($i,%by_name) = 0;
            while ($body =~ m{\bat (?:[\w.\$@/-]+/)?([\w.\$]+)\.([\w\$<>]+)\(([\w\$]+)\.java:(\d+)\)}gu) {
                my ($cls,$name,$stem,$line) = ($1,$2,$3,$4);
                $name = (split /[.\$]/,$cls,-1)[-1] if $name eq '<init>';
                push @{$by_name{encode_utf8("$stem\t$name")}},[++$i,0+$line];
            }
            my (%pos,%exact,%best,%unique);
            for my $entry (@{$inputs{$key} // []}) {
                my ($rank,$method,$stem,$name,$lo,$hi) = @$entry;
                my $group = "$stem\t$name";
                my $rows = $by_name{$group} // die "no observation $key $method";
                $unique{$group}=1;
                for my $obs (@$rows) {
                    my ($number,$line)=@$obs;
                    my $inside = 0+($lo <= $line && $line <= $hi);
                    my $score = (1 + 0.20*$inside)/(1+0.15*($number-1));
                    $best{$rank}=$score if !defined $best{$rank} || $score > $best{$rank};
                    $pos{$number}=1;
                    ++$exact{$number} if $inside;
                    push @{$matches{$key}}, [$rank,$number,$line,$inside];
                }
                die "order $key" if $rank>1 && $best{$rank}>$best{$rank-1}+1e-12;
            }
            my @hit = grep { $exact{$_} == 1 } keys %exact;
            $count{$key} = join(',', $key,$wave{$key},$i,scalar(keys %pos),scalar(keys %unique),
                scalar(@{$inputs{$key} // []}),scalar(keys %exact),scalar(@hit));
        }
        close $f or die $p;
        sleep 0.1;
    }
}
open my $out,'>',$lines or die $!;
print $out "issue\tposition\toccurrence\tline\tinside\n";
print "issue,dataset,observed,linked,names,candidates,inside,unique_inside\n";
for my $key (@order) {
    die "missing $key" unless $read{$key};
    print $count{$key},"\n";
    for my $row (@{$matches{$key} // []}) { print $out join("\t",$key,@$row),"\n" }
}
close $out or die $!;
