use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use ApacheFields qw(production);
use FileKind qw(kind);
use Digest::SHA qw(sha256_hex);
use List::Util qw(sum);

my $root=shift or die "mirror directory";
$ENV{GIT_NO_LAZY_FETCH}=$ENV{GIT_NO_REPLACE_OBJECTS}=1;
my $history=index_by("results/strict-depth.csv","issue");
my $panel=index_by("whole/results/nineteenth/masks.csv","issue");
my @bins=qw(modified added deleted type_change excluded_java native jvm scripts other);
my %seen;
print join(',',qw(wave issue repo family group gold paths),@bins,qw(tree_delta)),"\n";
for my $set (qw(ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth nineteenth nineteenth-legacy)) {
    (my $wave=$set)=~s/-legacy$//;
    my $trial=$wave eq 'nineteenth';
    for my $p (rows("results/$set-pairs.csv")) {
        my ($k,$repo,$parent,$fix)=@$p{qw(issue repo parent fix)};
        my $f=$trial?$panel->{$k}:$history->{$k};
        next unless $trial || $f;
        die "identity $k" if !$f || $seen{$k}++ || (!$trial && ($wave ne $f->{wave} || $repo ne $f->{repo}));
        my $family=$trial?$f->{family}:'history';
        my $group=$trial?($f->{primary}?'primary':'other'):$f->{group};
        my @git=('git','-C',"$root/$wave/$repo.git");
        open my $h,'-|',@git,'diff-tree','--no-commit-id','--no-renames','-r','-z','--raw','--no-abbrev',$parent,$fix or die $!;
        local $/;
        my $delta=<$h>;
        close $h or die "$k tree";
        my @items=split /\0/,$delta;
        die "$k delta" unless length($delta) && $delta=~/\0\z/ && @items%2==0;
        my %bins=map {$_=>0} @bins;
        my %status=(M=>'modified',A=>'added',D=>'deleted',T=>'type_change');
        my $total=@items/2;
        while (@items) {
            my ($raw,$path)=splice @items,0,2;
            my ($op)=$raw=~/^:\d+ \d+ [a-f0-9]{40} [a-f0-9]{40} ([AMDT])$/;
            die "$k change" unless $op && length($path);
            my $bin=production($path,$wave)?$status{$op}:kind($path);
            $bin='excluded_java' if $bin eq 'java';
            $bins{$bin}++;
        }
        die "$k production" unless $bins{modified}==$p->{files} && $total==sum(values %bins);
        print join(',',$wave,$k,$repo,$family,$group,$f->{gold},$total,@bins{@bins},sha256_hex($delta)),"\n";
    }
}
die "reports" unless keys(%seen)==298;
