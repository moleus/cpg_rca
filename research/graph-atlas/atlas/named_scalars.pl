use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use ApacheFields qw(digest log_lines);
use AtlasTables qw(rows index_by);
use JSON::PP;
my ($root)=@ARGV;
my $cases=index_by("results/target-families.csv","issue");
my %by;
push @{$by{$_->{wave}}},$_->{issue} for values %$cases;
my @types=qw(minus_one zero other_integer boolean null_value);
print join(',',qw(wave issue overlap lines named_lines keys repeated changed),@types),"\n";
for my $w (sort keys %by) {
    my $pairs=index_by("results/$w-pairs.csv","issue");
    my %selection=map {$_=>1} @{$by{$w}};
    my @pages=sort glob "$root/$w/jira/*/*.json";
    die "pages $w" unless @pages;
    open my $j,'-|','jq','-c','--argjson','keep',encode_json(\%selection),
        '.issues[] | select($keep[.key]) | [.key,.fields]',@pages or die $!;
    my %out;
    while (<$j>) {
        my ($k,$fields)=@{decode_json($_)};
        my $a=delete $cases->{$k};
        die "hash $k" unless $a && $w eq $a->{wave} && digest($fields) eq $pairs->{$k}{fields_sha256};
        my @lines=log_lines($fields->{description});
        die "lines $k" unless @lines==$pairs->{$k}{logs};
        my (%values,%types,%count);
        my $n=0;
        for my $l (@lines) {
            my $named=0;
            while ($l=~/(?:^|[\s,;(\[{])([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*(-?[0-9]+|true|false|null)(?=$|[\s,;)\]}])/g) {
                my ($key,$v)=($1,$2);
                my $class=$v eq '-1'?'minus_one':$v eq '0'?'zero':$v eq 'null'?'null_value'
                    :$v=~/^(?:true|false)$/?'boolean':'other_integer';
                $types{$class}++;
                $values{$key}{$v}++;
                $count{$key}++;
                $named=1;
            }
            $n+=$named;
        }
        my $repeat=grep {$_>1} values %count;
        my $changed=grep {keys(%$_)>1} values %values;
        $out{$k}=join(',',@$a{qw(wave issue overlap)},scalar(@lines),$n,scalar(keys %count),
            $repeat,$changed,map {$types{$_}//0} @types);
    }
    close $j or die "jq $w";
    die "coverage $w" unless keys(%out)==keys(%selection);
    print $out{$_},"\n" for sort keys %out;
}
die "missing" if keys %$cases;
