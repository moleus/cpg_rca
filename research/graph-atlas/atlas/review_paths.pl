use strict;
use warnings;
use Digest::SHA;

my ($cache)=@ARGV;
sub read_table {
    my ($filename)=@_;
    local $_;
    open my $h,'<',$filename or die "$filename: $!";
    chomp(my $line=<$h>);
    my @names=split /,/,$line;
    my %rows;
    while (<$h>) {
        chomp;
        my @fields=split /,/,$_,-1;
        die "$filename line $." if @names!=@fields || /"/;
        my %r;
        @r{@names}=@fields;
        next if $filename=~m{/(?:changes-dev|stages-study)\.csv$} && $r{repo}!~/^(flink|zookeeper)$/;
        die "duplicate $r{issue}" if $rows{$r{issue}};
        $rows{$r{issue}}=\%r;
    }
    return \%rows;
}
my ($pairs,$patch,$study,$cases)=map {read_table("results/$_.csv")} qw(original-pairs changes-dev stages-study original-path-cases);
for ($pairs,$patch,$study,$cases) { die "cohort count" unless keys(%$_)==271 }
my %rename=qw(dependency build_dependency context context_transfer exception exception_transfer retry network_retry);
my @routes=qw(root_only no_seed values receiver deep_receiver exact deep_bothcall no_link);
my @cols=(qw(reports strict gold substantive off_root off_expr prior),@routes,qw(unlimited prior_and_unlimited missed_reachable missed_behind_ten));
my (%seen,%counts);
for my $source (qw(original zookeeper flink)) {
    my $rows=read_table("$source-reviews.csv");
    for my $id (sort keys %$rows) {
        my $rec=$rows->{$id};
        my ($p,$d,$s,$r)=map {$_->{$id} // die "$id missing"} ($pairs,$patch,$study,$cases);
        die "$id review" if $seen{$id}++ || !$rec->{patch_observation}
            || $source ne ($p->{strict} ? 'original' : $p->{repo})
            || $p->{strict} && $r->{review} ne $rec->{mechanism};
        for ($d,$s,$r) {die "$id project" unless $_->{repo} eq $p->{repo}}
        for ($s,$r) {die "$id membership" unless $_->{strict}==$p->{strict} && $_->{gold}==$p->{gold}}
        die "$id labels" unless $p->{off_root}==$r->{off_root} && $r->{off_expr}<=$r->{off_root}
            && $s->{changed}<=$s->{gold} && $d->{patch_sha256}=~/^[0-9a-f]{64}$/;
        my $family=$rename{$rec->{mechanism}} // $rec->{mechanism};
        if (defined $cache && $family ne 'unassessed') {
            open my $file,'<:raw',"$cache/$id.diff" or die "$id $!";
            die "$id patch" unless Digest::SHA->new(256)->addfile($file)->hexdigest eq $d->{patch_sha256};
        }
        my $route=$r->{first_route};
        die "$id route" unless grep {$_ eq $route} @routes;
        my $reach=0+($r->{deep_receiver_best}>=0);
        my $miss=$reach && !$r->{prior} ? 1 : 0;
        for my $group ('all',$p->{repo},"review.$family") {
            my $c=($counts{$group}//={});
            ++$c->{reports};
            $c->{$_}+=$r->{$_} for qw(strict gold off_root off_expr prior);
            $c->{substantive}+=$s->{changed};
            ++$c->{$route};
            $c->{unlimited}+=$reach;
            $c->{prior_and_unlimited}+=$reach && $r->{prior} ? 1 : 0;
            $c->{missed_reachable}+=$miss;
            $c->{missed_behind_ten}+=$miss && $r->{deep_receiver_before}>=10 ? 1 : 0;
        }
    }
}
die "review coverage" unless keys(%seen)==271 && $counts{all}{strict}==60;
print join(',',"group",@cols),"\n";
for my $g (sort keys %counts) {
    print join(',',$g,map {$counts{$g}{$_}//0} @cols),"\n";
}
